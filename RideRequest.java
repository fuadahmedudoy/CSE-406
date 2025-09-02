package lab5;
//You are NOT allowed to add any "import" statement other than 
//the ones already in the starter files. 

///////////////////////////////////////////////////////////////////////////
//Full Name : Tahrim Jahan Maisha
//Yorku Email : maisha16@my.yorku.ca
//Date : 05/07/2025
//Authenticity Declaration :
//I declare this submission is the result of my own work and has not been
//shared with any other student or 3rd party content provider.This submitted
//piece of work is entirely of my own creation.
//////////////////////////////


public class RideRequest {
	
	
	// TODO: Your implementation starts here
	/*  Your implementation starts here
	 * Recall that :
	 * 1. No System.out.println statements should appear here.
	 * 	  Instead, you need to return the result.
	 * 2. No Scanner operations should appear here (e.g., input.nextInt()).
	 *    Instead, refer to the input parameters of this method.   
	 */

	private String name;
    private String rideInfo;
    private double price;
    private boolean discountFlag;


    private static double taxRate;
    private static double discountRate;
    private static int count = 0;

    public RideRequest() {
        name = "";
        rideInfo = "";
        price = 0.0;
        discountFlag = false;
    }

    public RideRequest(RideRequest other) {
        if (other == null) {
            throw new IllegalArgumentException("RideRequest cannot be null.");
        }
        name = other.name;
        rideInfo = other.rideInfo;
        price = other.price;
        discountFlag = other.discountFlag;
    }

    public RideRequest(String input) {                       
        if (input == null || input.trim().isEmpty()) {
            throw new IllegalArgumentException("Input cannot be null or empty.");
        }

        String[] parts = input.split(",");
        if (parts.length != 4) {
            throw new IllegalArgumentException("Input must contain 4 comma-separated values.");
        }

        name = cleanName(parts[0]);
        rideInfo = parts[1];                                                               

        try {
            price = Double.parseDouble(parts[2]);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("Invalid price format.");
        }

        discountFlag = parts[3].trim().equalsIgnoreCase("Y");
    }

    private String cleanName(String n) {
        if (n == null) return "";
        // String trimmed = n.trim();
        return trimmed.length() > 10 ? trimmed.substring(0, 10) : trimmed;
    }

    public String getCustomerName() {
        return name;
    }
    public void setCustomerName(String name) {
        this.name = name;
    }

    public String getRideDetails() {
        return rideInfo;
    }

    public void setRideDetails(String rideDetails) {
        this.rideInfo = rideDetails;
    }

    public double getRidePrice() {
        return price;
    }

    public void setRidePrice(double ridePrice) {
        this.price = ridePrice;
    }

    public boolean isHasDiscount() {
        return discountFlag;
    }
    
    public void setHasDiscount(boolean hasDiscount) {
        this.discountFlag = hasDiscount;
    }

    public static void setTaxrate(double rate) {
        taxRate = rate;
    }

    public static double getTaxrate() {
        return taxRate;
    }

    public static void setDiscount(double rate) {
        discountRate = rate;
    }

    public static double getDiscount() {
        return discountRate;
    }

    @Override
    public String toString() {
        count++;

        double taxed = price * (1 + taxRate);
        String taxedStr = String.format("%.2f", taxed);

        String result = "";                                    
        result += String.format("%2d. ", count);                          
        result += String.format("%-10s", name.trim());                    
        result += "|";
        result += String.format("%-25s", rideInfo.trim());               
        result += "|";
        result += String.format("%-11s", taxedStr);                       

        if (discountFlag) {
            double discounted = taxed * (1 - discountRate);
            String discountedStr = String.format("%.2f", discounted);   
            result += " | " + String.format("%12s", discountedStr);       
        } else {
            result += " |";
        }

        return result;
    }
}
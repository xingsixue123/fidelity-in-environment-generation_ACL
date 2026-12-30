`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk_in,
    input wire rst,
    output logic clk_out7
);

integer count;
reg rising_part,falling_part;
always @(posedge clk_in or negedge rst)
 if(!rst)begin count<=0;rising_part<=0;end
 else begin count<=(count==6)?0:count+1;if(count==3)rising_part<=1;else if(count==6)rising_part<=0;end
always @(negedge clk_in or negedge rst)
 if(!rst)falling_part<=0;
 else if(count==3)falling_part<=1;else if(count==6)falling_part<=0;
assign clk_out7=rising_part|falling_part;
endmodule

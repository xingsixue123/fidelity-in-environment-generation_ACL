`timescale 1ns/1ps
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic [3:0] gray_out);
reg [3:0] binary;
reg half;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin binary<=0; half<=0; end
 else begin half<=!half; if(half) binary<=binary+1'b1; end
assign gray_out=binary^(binary>>1);
endmodule

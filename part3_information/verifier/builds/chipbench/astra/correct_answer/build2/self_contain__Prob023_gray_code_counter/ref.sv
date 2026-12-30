`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    output logic [3:0] gray_out
);

reg [4:0] count;
wire [3:0] next_binary=(count+1'b1)>>1;
always @(posedge clk or negedge rst_n)
 if(!rst_n)begin count<=0;gray_out<=0;end
 else begin count<=count+1'b1;gray_out<=next_binary^(next_binary>>1);end
endmodule

`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk_fast,
    input wire clk_slow,
    input wire rst_n,
    input wire data_in,
    output logic data_out
);

reg toggle,stage1,stage2;
always @(posedge clk_fast or negedge rst_n)
 if(!rst_n)toggle<=0;else if(data_in)toggle<=!toggle;
always @(posedge clk_slow or negedge rst_n)
 if(!rst_n)begin stage1<=0;stage2<=0;data_out<=0;end
 else begin stage1<=toggle;stage2<=stage1;data_out<=stage1^stage2;end
endmodule

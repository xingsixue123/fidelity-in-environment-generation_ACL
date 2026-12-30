`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire data,
    input wire data_valid,
    output logic match
);

integer prefix;
assign match=rst_n && prefix==4;
always @(posedge clk or negedge rst_n)
 if(!rst_n)prefix<=0;
 else if(prefix==4)prefix<=(data_valid && !data)?1:0;
 else if(data_valid)case(prefix)
 0:prefix<=data?0:1;1:prefix<=data?2:1;2:prefix<=data?3:1;3:prefix<=data?0:4;
 endcase
endmodule

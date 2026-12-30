`timescale 1ns/1ps
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire a,
    output logic match);
reg [8:0] history; reg pending; 
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin history<=0; match<=0; pending<=0; end
 else begin history<={history[7:0],a}; pending<=(history[8:6]==3'b011 && history[2:0]==3'b110); match<=pending; end
endmodule

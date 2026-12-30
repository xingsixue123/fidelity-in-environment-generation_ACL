`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire data,
    output logic match,
    output logic not_match
);
reg [5:0] history; integer phase;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin history<=0; phase<=0; match<=0; not_match<=0; end
 else begin
  history<={history[4:0],data}; match<=0; not_match<=0;
  if(phase==5) begin phase<=0; match<=({history[4:0],data}==6'b011100); not_match<=({history[4:0],data}!=6'b011100); end
  else phase<=phase+1;
 end
endmodule

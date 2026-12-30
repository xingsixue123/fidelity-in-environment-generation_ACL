`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [1:0] wave_choice,
    output logic [4:0] wave
);
integer square_count; reg rising; reg [1:0] previous;
wire changed=(wave_choice!=previous);
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin wave<=0;square_count<=0;rising<=1;previous<=0;end
 else begin
  previous<=wave_choice;
  if(changed) square_count<=1;
  else square_count<=(square_count==9)?0:square_count+1;
  case(wave_choice)
   0:if(!changed&&square_count==9) wave<=(wave==20)?0:20;
   1:wave<=(wave==20)?0:wave+1'b1;
   2:begin
    if(wave==0) begin wave<=1;rising<=1;end
    else if(wave==20 || changed || !rising) begin wave<=wave-1'b1;rising<=0;end
    else begin wave<=wave+1'b1;rising<=1;end
   end
  endcase
 end
endmodule

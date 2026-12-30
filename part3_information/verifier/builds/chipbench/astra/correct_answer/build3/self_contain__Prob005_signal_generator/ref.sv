`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire [2-1:0] wave_choice,
 output logic [5-1:0] wave
);

integer square_age;
reg [1:0] previous_choice;
reg rising;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin wave<=0; square_age<=0; previous_choice<=0; rising<=1; end
 else begin
  previous_choice<=wave_choice;
  if(wave_choice!=previous_choice) square_age<=1;
  else square_age<=(square_age==9)?0:square_age+1;
  case(wave_choice)
  0:if(wave_choice==previous_choice && square_age==9) wave<=(wave==20)?0:20;
  1:wave<=(wave==20)?0:wave+1'b1;
  2:begin
   if(wave==0) begin wave<=1; rising<=1; end
   else if(wave==20) begin wave<=19; rising<=0; end
   else if(wave_choice!=previous_choice || !rising) begin wave<=wave-1'b1; rising<=0; end
   else wave<=wave+1'b1;
  end
  endcase
 end

endmodule

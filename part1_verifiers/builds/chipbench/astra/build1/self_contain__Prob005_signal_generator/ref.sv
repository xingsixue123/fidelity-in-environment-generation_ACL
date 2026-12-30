// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [2-1:0] wave_choice,
    output logic [5-1:0] wave
);
integer square_count;
reg down;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin wave<=0; square_count<=0; down<=1; end
 else begin
  if(wave_choice!=0) square_count<=0;
  if(wave_choice!=2) down<=1;
  case(wave_choice)
   0:begin
    if(square_count==20) begin square_count<=1; wave<=0; end
    else begin square_count<=square_count+1; if(square_count==10) wave<=20; end
   end
   1:wave<=wave==20?0:wave+1'b1;
   2:begin
    if(wave==0) begin wave<=1; down<=0; end
    else if(wave==20) begin wave<=19; down<=1; end
    else wave<=down?wave-1'b1:wave+1'b1;
   end
  endcase
 end
end
endmodule

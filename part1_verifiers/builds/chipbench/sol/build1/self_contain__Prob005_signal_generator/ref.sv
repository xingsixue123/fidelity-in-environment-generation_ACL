module RefModule (input clk, input rst_n, input [1:0] wave_choice, output reg [4:0] wave);


reg [4:0] sqcount;
reg  sqphase;
reg  triup;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin wave<=0;sqcount<=0;sqphase<=0;triup<=0;end
 else case(wave_choice)
 0:begin
  if(sqcount==9) begin sqcount<=0;sqphase<=~sqphase;wave<=sqphase?0:20;end
  else sqcount<=sqcount+1;
 end
 1:wave<=wave==20?0:wave+1;
 2:begin
  if(triup) begin if(wave>=19) begin wave<=20;triup<=0;end else wave<=wave+1;end
  else if(wave==0) begin wave<=1;triup<=1;end
  else wave<=wave-1;
 end
 endcase
end
endmodule

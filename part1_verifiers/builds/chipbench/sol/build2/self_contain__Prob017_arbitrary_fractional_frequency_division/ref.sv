module RefModule(input clk_in,rst,output reg clk_out);
reg [6:0] cyc_cnt;
reg [3:0] phase,div_;
always @(posedge clk_in or negedge rst) if(!rst) begin
 cyc_cnt<=0;phase<=0;div_<=8;clk_out<=0;
end else begin
 clk_out<=phase<=3;
 if(cyc_cnt==86) cyc_cnt<=0; else cyc_cnt<=cyc_cnt+1'b1;
 if(phase==div_-1) begin
  phase<=0;
  if(cyc_cnt==23) div_<=9;
  else if(cyc_cnt==86) div_<=8;
 end else phase<=phase+1'b1;
end
endmodule

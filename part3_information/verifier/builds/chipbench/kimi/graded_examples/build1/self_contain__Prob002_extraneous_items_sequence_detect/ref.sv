module RefModule(input clk,rst_n,a,output match);
 reg [8:0] a_tem;reg match_f,match_b;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin a_tem<=0;match_f<=0;match_b<=0;end
  else begin a_tem<={a_tem[7:0],a};match_f<=(a_tem[8:6]==3'b011);match_b<=(a_tem[2:0]==3'b110);end
 end
 assign match=match_f&match_b;
endmodule

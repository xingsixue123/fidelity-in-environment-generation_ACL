module RefModule(input clk,rst_n,data,output reg match,not_match);
 reg [2:0] count;reg bad;
 wire [2:0] pos=(count==6)?0:count;
 wire expected_bit=(pos>=1&&pos<=3);
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin count<=0;bad<=0;end
  else begin count<=pos+1;bad<=((pos==0)?0:bad)|(data!=expected_bit);end
 end
 always @*begin match=rst_n&&(count==6)&&!bad;not_match=rst_n&&(count==6)&&bad;end
endmodule

module RefModule(input clk,rst_n,data,output reg match,not_match);reg[2:0]cnt;reg err;
wire[2:0]pos=(cnt==6)?0:cnt;wire[5:0]pattern=6'b011100;wire exp_bit=pattern[5-pos];
always @(posedge clk or negedge rst_n)if(!rst_n)begin cnt<=0;err<=0;end
else begin cnt<=pos+1;err<=((pos==0)?0:err)|(data!=exp_bit);end
always @*begin match=rst_n&&(cnt==6)&&!err;not_match=rst_n&&(cnt==6)&&err;end endmodule

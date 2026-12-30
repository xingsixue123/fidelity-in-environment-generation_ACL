module RefModule(input clk,rst,data,output reg flag);reg[2:0]st;
always @(posedge clk or negedge rst)if(!rst)begin st<=0;flag<=0;end else begin flag<=(st==4);
 case(st)0:st<=data?1:0;1:st<=data?1:2;2:st<=data?3:0;3:st<=data?4:2;4:st<=data?1:2;default:st<=0;endcase end endmodule

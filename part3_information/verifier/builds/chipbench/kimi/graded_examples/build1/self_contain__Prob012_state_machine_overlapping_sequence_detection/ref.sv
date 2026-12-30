module RefModule(input clk,rst,data,output reg flag);
 localparam S0=0,S1=1,S2=2,S3=3,S4=4;reg [2:0] state;
 always @(posedge clk or negedge rst)begin
  if(!rst)begin state<=S0;flag<=0;end
  else begin flag<=(state==S4);case(state)
   S0:state<=data?S1:S0;S1:state<=data?S1:S2;S2:state<=data?S3:S0;
   S3:state<=data?S4:S2;S4:state<=data?S1:S2;default:state<=S0;
  endcase end
 end
endmodule

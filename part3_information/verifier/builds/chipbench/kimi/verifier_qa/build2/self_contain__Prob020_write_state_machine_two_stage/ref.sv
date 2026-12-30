module RefModule(input clk,rst,data,output reg flag);reg[2:0]state,next_state;
always @*case(state)0:next_state=data?1:0;1:next_state=data?2:1;2:next_state=data?3:2;3:next_state=data?4:3;4:next_state=data?1:0;default:next_state=0;endcase
always @(posedge clk or negedge rst)if(!rst)state<=0;else state<=next_state;always @*flag=rst&&(state==4);endmodule

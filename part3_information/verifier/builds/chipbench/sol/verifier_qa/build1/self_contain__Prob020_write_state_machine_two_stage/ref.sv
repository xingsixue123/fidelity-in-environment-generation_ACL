module RefModule(input wire clk,
input wire rst,
input wire data,
output logic flag);
reg [2:0] state;always @(posedge clk or negedge rst) if(!rst) state<=0;else case(state) 0:state<=data?1:0;1:state<=data?2:1;2:state<=data?3:2;3:state<=data?4:3;4:state<=data?1:0;endcase assign flag=rst && state==4;
endmodule

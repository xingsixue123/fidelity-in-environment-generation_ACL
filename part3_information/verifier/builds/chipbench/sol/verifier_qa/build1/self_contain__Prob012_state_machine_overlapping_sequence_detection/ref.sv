module RefModule(input wire clk,
input wire rst,
input wire data,
output logic flag);
reg [2:0] state; always @(posedge clk or negedge rst) if(!rst) begin state<=0;flag<=0;end else begin flag<=state==4; case(state) 0:state<=data?1:0;1:state<=data?1:2;2:state<=data?3:0;3:state<=data?4:2;4:state<=data?1:2;endcase end
endmodule

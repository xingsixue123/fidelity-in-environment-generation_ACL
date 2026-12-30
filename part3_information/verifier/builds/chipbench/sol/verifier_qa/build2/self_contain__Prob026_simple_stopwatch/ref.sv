module RefModule(clk,rst_n,second,minute);
input clk;input rst_n;
output [5:0] second;output [5:0] minute;
reg [5:0] second,minute; always @(posedge clk or negedge rst_n) if(!rst_n) begin second<=0; minute<=0; end else if(minute!=60) begin if(second==60) begin second<=1; minute<=minute+1'b1; end else second<=second+1'b1; end
endmodule

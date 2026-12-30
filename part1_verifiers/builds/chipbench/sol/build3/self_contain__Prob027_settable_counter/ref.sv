module RefModule(clk,rst_n,set,set_num,zero,number);
input wire clk;
input wire rst_n;
input wire set;
input wire [3:0] set_num;
output reg zero;
output reg [3:0] number;
reg [3:0] cnt;always @(posedge clk or negedge rst_n) if(!rst_n)begin cnt<=0;number<=0;zero<=0;end else begin cnt<=set?set_num:cnt+1'b1;number<=cnt;zero<=cnt==0;end
endmodule

module RefModule(clk,rst_n,data,match,not_match);
input wire clk;
input wire rst_n;
input wire data;
output reg match;
output reg not_match;
reg [2:0] cnt; reg [5:0] sh;  always @(posedge clk or negedge rst_n) if(!rst_n) begin cnt<=0; sh<=0; match<=0; not_match<=0; end else begin match<=0; not_match<=0; sh<={sh[4:0],data}; if(cnt==5) begin cnt<=0; match<=({sh[4:0],data}==6'b011100); not_match<=({sh[4:0],data}!=6'b011100); end else cnt<=cnt+1'b1; end
endmodule

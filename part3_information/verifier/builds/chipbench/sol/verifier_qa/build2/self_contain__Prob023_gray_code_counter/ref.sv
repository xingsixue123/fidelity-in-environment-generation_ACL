module RefModule(clk,rst_n,gray_out);
input clk;input rst_n;
output [3:0] gray_out;
reg [3:0] gray_out,bin; reg phase; wire [3:0] nextb=bin+1'b1; always @(posedge clk or negedge rst_n) if(!rst_n) begin gray_out<=0; bin<=0; phase<=0; end else begin phase<=~phase; if(phase) begin bin<=nextb; gray_out<=nextb^(nextb>>1); end end
endmodule

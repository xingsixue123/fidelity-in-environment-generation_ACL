module RefModule(clk,rst_n,a,match);
input wire clk;
input wire rst_n;
input wire a;
output reg match;
reg [8:0] sh; reg front,back; always @(posedge clk or negedge rst_n) if(!rst_n) begin sh<=0; front<=0; back<=0; match<=0; end else begin sh<={sh[7:0],a}; front<=sh[8:6]==3'b011; back<=sh[2:0]==3'b110; match<=front&back; end
endmodule

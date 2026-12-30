module RefModule(clk,rst_n,gray_out);
input wire clk;
input wire rst_n;
output wire [3:0] gray_out;
reg [3:0] bin; reg phase; assign gray_out=bin^(bin>>1); always @(posedge clk or negedge rst_n) if(!rst_n) begin bin<=0;phase<=0;end else begin phase<=~phase; if(phase)bin<=bin+1'b1;end
endmodule

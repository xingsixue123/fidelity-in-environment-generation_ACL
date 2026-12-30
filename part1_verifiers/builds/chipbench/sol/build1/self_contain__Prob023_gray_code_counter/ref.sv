module RefModule (input clk, input rst_n, output reg [3:0] gray_out);

reg [3:0] bin;
reg  phase;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin gray_out<=0;bin<=0;phase<=0;end
 else begin phase<=~phase;if(phase) begin bin<=bin+1;gray_out<=((bin+4'd1)>>1)^(bin+4'd1);end end
end
endmodule

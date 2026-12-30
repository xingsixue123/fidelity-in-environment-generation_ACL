module RefModule(input wire clk_fast,
input wire clk_slow,
input wire rst_n,
input wire data_in,
output logic data_out);
reg toggle_,s1,s2,s3;always @(posedge clk_fast or negedge rst_n) if(!rst_n) toggle_<=0;else if(data_in) toggle_<=~toggle_;always @(posedge clk_slow or negedge rst_n) if(!rst_n) begin s1<=0;s2<=0;s3<=0;data_out<=0;end else begin s1<=toggle_;s2<=s1;s3<=s2;data_out<=s1^s2;end
endmodule

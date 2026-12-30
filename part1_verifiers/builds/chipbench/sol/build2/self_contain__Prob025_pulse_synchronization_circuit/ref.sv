module RefModule(input clk_fast, input clk_slow, input rst_n, input data_in, output logic data_out);
reg toggle_,s1,s2,s3;always @(posedge clk_fast or negedge rst_n) if(!rst_n) toggle_<=0;else if(data_in) toggle_<=~toggle_;always @(posedge clk_slow or negedge rst_n) if(!rst_n) begin s1<=0;s2<=0;s3<=0;end else begin s1<=toggle_;s2<=s1;s3<=s2;end
assign data_out=rst_n&&(s2^s3); endmodule

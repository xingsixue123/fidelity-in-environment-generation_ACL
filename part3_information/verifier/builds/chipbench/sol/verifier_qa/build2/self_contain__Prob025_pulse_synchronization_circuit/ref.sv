module RefModule(clk_fast,clk_slow,rst_n,data_in,data_out);
input clk_fast;input clk_slow;input rst_n;input data_in;
output data_out;
reg toggle,s1,s2,data_out; always @(posedge clk_fast or negedge rst_n) if(!rst_n) toggle<=0; else if(data_in) toggle<=~toggle; always @(posedge clk_slow or negedge rst_n) if(!rst_n) begin s1<=0; s2<=0; data_out<=0; end else begin s1<=toggle; s2<=s1; data_out<=s1^s2; end
endmodule

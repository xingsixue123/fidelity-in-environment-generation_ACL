module RefModule(
    input wire clk_fast,
    input wire clk_slow,
    input wire rst_n,
    input wire data_in,
    output logic data_out
);
reg toggle,s1,s2,old_s2;
always @(posedge clk_fast or negedge rst_n)
if(!rst_n) toggle<=0;else if(data_in) toggle<=~toggle;
always @(posedge clk_slow or negedge rst_n)
if(!rst_n) begin s1<=0;s2<=0;old_s2<=0;end
else begin s1<=toggle;s2<=s1;old_s2<=s2;end
assign data_out=s2^old_s2;
endmodule

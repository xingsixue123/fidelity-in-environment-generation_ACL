// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk_fast,
    input wire clk_slow,
    input wire rst_n,
    input wire data_in,
    output logic data_out);
reg toggle, sync1,sync2,previous;
always @(posedge clk_fast or negedge rst_n)
 if(!rst_n) toggle<=0; else if(data_in) toggle<=!toggle;
always @(posedge clk_slow or negedge rst_n)
 if(!rst_n) begin sync1<=0; sync2<=0; previous<=0; end
 else begin sync1<=toggle; sync2<=sync1; previous<=sync2; end
assign data_out=sync2^previous;
endmodule

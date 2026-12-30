module RefModule (
    input wire clk_fast,
    input wire clk_slow,
    input wire rst_n,
    input wire data_in,
    output logic data_out
);
reg toggle_flag,sync1,sync2,delayed;
always @(posedge clk_fast or negedge rst_n)
 if(!rst_n) toggle_flag<=0;else if(data_in) toggle_flag<=!toggle_flag;
always @(posedge clk_slow or negedge rst_n)
 if(!rst_n) begin sync1<=0;sync2<=0;delayed<=0;end
 else begin sync1<=toggle_flag;sync2<=sync1;delayed<=sync2;end
assign data_out=sync2^delayed;
endmodule

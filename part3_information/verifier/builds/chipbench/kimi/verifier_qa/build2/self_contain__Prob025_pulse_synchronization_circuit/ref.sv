module RefModule(input clk_fast,clk_slow,rst_n,data_in,output data_out);reg toggle_flag,sync1,sync2,sync2_delayed;
always @(posedge clk_fast or negedge rst_n)if(!rst_n)toggle_flag<=0;else if(data_in)toggle_flag<=~toggle_flag;
always @(posedge clk_slow or negedge rst_n)if(!rst_n)begin sync1<=0;sync2<=0;sync2_delayed<=0;end else begin sync1<=toggle_flag;sync2<=sync1;sync2_delayed<=sync2;end
assign data_out=rst_n&&(sync2^sync2_delayed);endmodule

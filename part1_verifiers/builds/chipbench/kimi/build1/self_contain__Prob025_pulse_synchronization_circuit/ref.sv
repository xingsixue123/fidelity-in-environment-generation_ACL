module RefModule(input logic clk_fast,clk_slow,rst_n,data_in,output logic data_out);
    logic toggle,sync1,sync2,sync3;
    always_ff @(posedge clk_fast or negedge rst_n)begin if(!rst_n)toggle<=0;else if(data_in)toggle<=~toggle;end
    always_ff @(posedge clk_slow or negedge rst_n)begin if(!rst_n)begin sync1<=0;sync2<=0;sync3<=0;end else begin sync1<=toggle;sync2<=sync1;sync3<=sync2;end end
    always_comb data_out=rst_n&&(sync2^sync3);
endmodule

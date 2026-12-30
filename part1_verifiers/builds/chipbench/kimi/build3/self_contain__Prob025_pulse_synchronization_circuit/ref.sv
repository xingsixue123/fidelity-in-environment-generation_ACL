module RefModule(input clk_fast,clk_slow,rst_n,data_in,output logic data_out);
    logic toggle_fast,sync_1,sync_2;
    always @(posedge clk_fast or negedge rst_n)if(!rst_n)toggle_fast<=0;else if(data_in)toggle_fast<=~toggle_fast;
    always @(posedge clk_slow or negedge rst_n)begin
        if(!rst_n)begin sync_1<=0;sync_2<=0;data_out<=0;end
        else begin sync_1<=toggle_fast;sync_2<=sync_1;data_out<=sync_1^sync_2;end
    end
endmodule

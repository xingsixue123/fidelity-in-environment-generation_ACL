module RefModule(input clk_fast,clk_slow,rst_n,data_in,output reg data_out);
    reg toggle_flag,sync_fast,sync_slow;
    always @(posedge clk_fast or negedge rst_n)begin if(!rst_n)toggle_flag<=0;else if(data_in)toggle_flag<=~toggle_flag;end
    always @(posedge clk_slow or negedge rst_n)begin
        if(!rst_n)begin sync_fast<=0;sync_slow<=0;data_out<=0;end
        else begin sync_fast<=toggle_flag;sync_slow<=sync_fast;data_out<=sync_fast^sync_slow;end
    end
endmodule

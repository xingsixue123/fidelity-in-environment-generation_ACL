module RefModule(input logic clk_fast,clk_slow,rst_n,data_in,output logic data_out);
    logic toggle_fast,sync_fast,sync_slow;
    always_ff @(posedge clk_fast or negedge rst_n)begin if(!rst_n)toggle_fast<=0;else if(data_in)toggle_fast<=~toggle_fast;end
    always_ff @(posedge clk_slow or negedge rst_n)begin
        if(!rst_n)begin sync_fast<=0;sync_slow<=0;data_out<=0;end
        else begin sync_fast<=toggle_fast;sync_slow<=sync_fast;data_out<=sync_fast^sync_slow;end
    end
endmodule

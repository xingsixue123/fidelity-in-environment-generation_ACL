module RefModule(
    input clk_in, rst, output logic clk_out7
);
    logic [2:0] cnt; logic clkp, clkn;
    always_ff @(posedge clk_in or negedge rst) begin
        if(!rst) begin cnt<=0; clkp<=0; end
        else begin if(cnt==6) cnt<=0; else cnt<=cnt+1; clkp <= (cnt==3); end
    end
    always_ff @(negedge clk_in or negedge rst) if(!rst) clkn<=0; else clkn <= (cnt==3);
    assign clk_out7 = clkp | clkn;
endmodule

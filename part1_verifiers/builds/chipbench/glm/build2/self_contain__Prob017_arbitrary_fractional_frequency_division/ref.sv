module RefModule(
    input clk_in, rst, output logic clk_out
);
    logic [6:0] cyc_cnt; logic [3:0] cnt; logic odd; logic [4:0] div;
    always_ff @(posedge clk_in or negedge rst) begin
        if(!rst) begin cyc_cnt<=0; cnt<=0; odd<=0; clk_out<=0; end
        else begin
            div = odd ? 5'd9 : 5'd8;
            if (cnt >= (div>>2)+1) clk_out <= 0; else clk_out <= 1;
            if (cnt == div-1) begin cnt<=0; if (odd) begin odd<=0; cyc_cnt<=cyc_cnt+1; end else begin odd<=1; cyc_cnt<=cyc_cnt+1; end end
            else cnt<=cnt+1;
            if (cyc_cnt == 23) odd <= 0;
            if (cyc_cnt == 86) odd <= 1;
        end
    end
endmodule

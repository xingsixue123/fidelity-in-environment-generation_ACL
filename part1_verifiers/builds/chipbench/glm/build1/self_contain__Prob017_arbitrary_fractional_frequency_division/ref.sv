module RefModule(
    input  logic clk_in,
    input  logic rst,
    output logic clk_out
);
    logic [6:0] cyc_cnt;
    logic [3:0] period_cnt;
    logic odd;
    logic [3:0] div;
    always_ff @(posedge clk_in or negedge rst) begin
        if (!rst) begin cyc_cnt <= 0; odd <= 0; period_cnt <= 0; clk_out <= 0; div <= 8; end
        else begin
            if (period_cnt == 0) begin
                div <= odd ? 9 : 8;
                clk_out <= 1;
                period_cnt <= div - 1;
            end else begin
                period_cnt <= period_cnt - 1;
                if (period_cnt == 4) clk_out <= 0;
            end
            if (cyc_cnt == (odd ? 86 : 23)) odd <= !odd;
            cyc_cnt <= (cyc_cnt == 86) ? 0 : cyc_cnt + 1;
        end
    end
endmodule

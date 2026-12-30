module RefModule (
    input wire clk,
    input logic rst,
    input wire clk_in,
    output logic clk_out
);
    logic [5:0] in_period;
    logic [6:0] cyc_cnt;
    logic odd_period;
    logic [4:0] div;
    always_ff @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            in_period <= 0;
            cyc_cnt <= 0;
            odd_period <= 0;
            clk_out <= 0;
        end else begin
            if (odd_period) begin
                div = 5'd9;
                if (in_period == div - 1) begin in_period <= 0; clk_out <= 1; end
                else begin in_period <= in_period + 1; clk_out <= (in_period <= 3); end
            end else begin
                div = 5'd8;
                if (in_period == div - 1) begin in_period <= 0; clk_out <= 1; end
                else begin in_period <= in_period + 1; clk_out <= (in_period <= 3); end
            end
            if (cyc_cnt == 7'd23) odd_period <= 1;
            else if (cyc_cnt == 7'd86) odd_period <= 0;
            cyc_cnt <= (cyc_cnt == 7'd86) ? 0 : cyc_cnt + 1;
        end
    end
endmodule


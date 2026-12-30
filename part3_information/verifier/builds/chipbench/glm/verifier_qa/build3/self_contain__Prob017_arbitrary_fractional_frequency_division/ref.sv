module RefModule(input clk_in, rst_n, output logic clk_out);
    parameter M_N = 8'd87;
    parameter c89 = 8'd24;
    parameter div_e = 5'd8;
    parameter div_o = 5'd9;
    logic [4:0] in_cnt;
    logic [6:0] cyc_cnt;
    logic even_period;
    logic [4:0] div;
    assign div = even_period ? div_e : div_o;
    always_ff @(posedge clk_in or negedge rst_n) begin
        if (!rst_n) begin
            clk_out <= 0; in_cnt <= 0; cyc_cnt <= 0; even_period <= 1;
        end else begin
            clk_out <= (in_cnt <= ((div >> 2) + 1));
            if (in_cnt == div-1) in_cnt <= 0; else in_cnt <= in_cnt + 1;
            if (cyc_cnt == M_N-1) cyc_cnt <= 0; else cyc_cnt <= cyc_cnt + 1;
            if (cyc_cnt == c89-1 || cyc_cnt == M_N-1) even_period <= !even_period;
        end
    end
endmodule

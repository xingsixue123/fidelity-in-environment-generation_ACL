module RefModule (
    input  logic clk_in,
    input  logic rst,
    output logic clk_out
);
    localparam logic [7:0] M_N   = 8'd87;
    localparam logic [7:0] c89   = 8'd24;
    localparam logic [4:0] div_e = 5'd8;
    localparam logic [4:0] div_o = 5'd9;

    logic [7:0] cyc_cnt;
    logic [4:0] div_cnt;
    logic       div_flag; // 0: even (8), 1: odd (9)

    always @(posedge clk_in or negedge rst) begin
        if (!rst)
            cyc_cnt <= 8'd0;
        else if (cyc_cnt == M_N - 8'd1)
            cyc_cnt <= 8'd0;
        else
            cyc_cnt <= cyc_cnt + 8'd1;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst)
            div_flag <= 1'b0;
        else if (cyc_cnt == c89 - 8'd1 || cyc_cnt == M_N - 8'd1)
            div_flag <= ~div_flag;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            div_cnt <= 5'd0;
            clk_out <= 1'b0;
        end else if (div_flag == 1'b0) begin
            if (div_cnt == div_e - 5'd1)
                div_cnt <= 5'd0;
            else
                div_cnt <= div_cnt + 5'd1;
            clk_out <= (div_cnt <= (div_e >> 2) + 5'd1);
        end else begin
            if (div_cnt == div_o - 5'd1)
                div_cnt <= 5'd0;
            else
                div_cnt <= div_cnt + 5'd1;
            clk_out <= (div_cnt <= (div_o >> 2) + 5'd1);
        end
    end
endmodule

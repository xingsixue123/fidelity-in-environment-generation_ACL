module RefModule (
    input  clk_in,
    input  rst,
    output clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;
    parameter div_e = 5'd8;
    parameter div_o = 5'd9;

    reg [7:0] cyc_cnt;
    reg [4:0] div_cnt;
    reg       div_flag;
    reg       clk_out_r;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
        end else if (cyc_cnt == M_N - 8'd1) begin
            cyc_cnt <= 8'd0;
        end else begin
            cyc_cnt <= cyc_cnt + 8'd1;
        end
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            div_flag <= 1'b0;
        end else if (cyc_cnt == c89 - 8'd1) begin
            div_flag <= 1'b1;
        end else if (cyc_cnt == M_N - 8'd1) begin
            div_flag <= 1'b0;
        end
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            div_cnt <= 5'd0;
        end else if (!div_flag) begin
            if (div_cnt == div_e - 5'd1)
                div_cnt <= 5'd0;
            else
                div_cnt <= div_cnt + 5'd1;
        end else begin
            if (div_cnt == div_o - 5'd1)
                div_cnt <= 5'd0;
            else
                div_cnt <= div_cnt + 5'd1;
        end
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            clk_out_r <= 1'b0;
        end else if (!div_flag) begin
            clk_out_r <= (div_cnt <= (div_e >> 2) + 5'd1);
        end else begin
            clk_out_r <= (div_cnt <= (div_o >> 2) + 5'd1);
        end
    end

    assign clk_out = clk_out_r;

endmodule

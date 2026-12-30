module RefModule (
    input      clk_in,
    input      rst,
    output reg clk_out
);

    localparam [7:0] M_N   = 8'd87;
    localparam [7:0] C89   = 8'd24;
    localparam [4:0] DIV_E = 5'd8;
    localparam [4:0] DIV_O = 5'd9;

    reg [7:0] cyc_cnt;
    reg [4:0] div_cnt;
    reg       div_flag;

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
        else if (cyc_cnt == C89 - 8'd1 || cyc_cnt == M_N - 8'd1)
            div_flag <= ~div_flag;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            div_cnt <= 5'd0;
        end else if (div_flag == 1'b0) begin
            if (div_cnt == DIV_E - 5'd1)
                div_cnt <= 5'd0;
            else
                div_cnt <= div_cnt + 5'd1;
        end else begin
            if (div_cnt == DIV_O - 5'd1)
                div_cnt <= 5'd0;
            else
                div_cnt <= div_cnt + 5'd1;
        end
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            clk_out <= 1'b0;
        end else if (div_flag == 1'b0) begin
            if (div_cnt <= (DIV_E >> 2) + 5'd1)
                clk_out <= 1'b1;
            else
                clk_out <= 1'b0;
        end else begin
            if (div_cnt <= (DIV_O >> 2) + 5'd1)
                clk_out <= 1'b1;
            else
                clk_out <= 1'b0;
        end
    end

endmodule

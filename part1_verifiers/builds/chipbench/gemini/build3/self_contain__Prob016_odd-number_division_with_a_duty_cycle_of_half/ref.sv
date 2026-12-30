module RefModule (
    input  clk_in,
    input  rst,
    output clk_out7
);
    reg [2:0] cnt;
    reg       clkp;
    reg       clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cnt <= 3'd0;
        end else if (cnt == 3'd6) begin
            cnt <= 3'd0;
        end else begin
            cnt <= cnt + 3'd1;
        end
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            clkp <= 1'b0;
        end else if (cnt == 3'd3) begin
            clkp <= 1'b1;
        end else if (cnt == 3'd6) begin
            clkp <= 1'b0;
        end
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst) begin
            clkn <= 1'b0;
        end else if (cnt == 3'd3) begin
            clkn <= 1'b1;
        end else if (cnt == 3'd6) begin
            clkn <= 1'b0;
        end
    end

    assign clk_out7 = clkp | clkn;

endmodule

module RefModule (
    input  logic clk_in,
    input  logic rst,
    output logic clk_out7
);
    logic [2:0] cnt;
    logic       clkp, clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst)
            cnt <= 3'd0;
        else if (cnt == 3'd6)
            cnt <= 3'd0;
        else
            cnt <= cnt + 3'd1;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst)
            clkp <= 1'b0;
        else if (cnt == 3'd3)
            clkp <= 1'b1;
        else if (cnt == 3'd6)
            clkp <= 1'b0;
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst)
            clkn <= 1'b0;
        else if (cnt == 3'd3)
            clkn <= 1'b1;
        else if (cnt == 3'd6)
            clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule

module RefModule(
    input  logic clk_in,
    input  logic rst,
    output logic clk_out7
);
    logic [2:0] count;
    logic clkp, clkn;
    always_ff @(posedge clk_in or negedge rst) begin
        if (!rst) begin count <= 0; clkp <= 0; end
        else begin
            if (count == 6) count <= 0; else count <= count + 1;
            if (count == 3) clkp <= 1;
            else if (count == 6) clkp <= 0;
        end
    end
    always_ff @(negedge clk_in or negedge rst) begin
        if (!rst) clkn <= 0;
        else if (count == 3) clkn <= 1;
        else if (count == 6) clkn <= 0;
    end
    assign clk_out7 = clkp | clkn;
endmodule

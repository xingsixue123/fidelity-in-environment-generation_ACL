module RefModule (
    input wire clk,
    input logic rst,
    input wire clk_in,
    output logic clk_out7
);
    logic [2:0] count;
    logic clkp, clkn;
    always_ff @(posedge clk_in or negedge rst) begin
        if (!rst) begin count <= 0; clkp <= 0; end
        else begin
            count <= (count == 6) ? 0 : count + 1;
            clkp <= (count == 3);
        end
    end
    always_ff @(negedge clk_in or negedge rst) begin
        if (!rst) clkn <= 0;
        else clkn <= (count == 3);
    end
    assign clk_out7 = clkp | clkn;
endmodule


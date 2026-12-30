module RefModule(input clk_in, rst_n, output logic clk_out7);
    logic [2:0] counter;
    logic clkp, clkn;
    always_ff @(posedge clk_in or negedge rst_n) begin
        if (!rst_n) begin counter <= 0; clkp <= 0; end
        else begin
            if (counter == 3) clkp <= 1;
            else if (counter == 6) clkp <= 0;
            counter <= (counter == 6) ? 0 : counter + 1;
        end
    end
    always_ff @(negedge clk_in or negedge rst_n) begin
        if (!rst_n) clkn <= 0;
        else if (counter == 3) clkn <= 1;
        else if (counter == 6) clkn <= 0;
    end
    assign clk_out7 = clkp | clkn;
endmodule

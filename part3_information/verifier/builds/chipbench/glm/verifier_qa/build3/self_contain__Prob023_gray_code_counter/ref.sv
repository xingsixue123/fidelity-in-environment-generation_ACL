module RefModule(input clk, rst_n, output logic [3:0] gray_out);
    logic [3:0] binary;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin binary <= 0; gray_out <= 0; end
        else begin
            if (tick) binary <= binary + 1;
            gray_out <= binary ^ (binary >> 1);
        end
    end
    logic tick;
    always_ff @(posedge clk or negedge rst_n) if (!rst_n) tick <= 0; else tick <= !tick;
endmodule

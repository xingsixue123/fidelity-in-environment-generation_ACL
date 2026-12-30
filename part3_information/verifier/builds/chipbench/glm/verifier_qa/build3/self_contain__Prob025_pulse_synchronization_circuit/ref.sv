module RefModule(input clk_fast, clk_slow, rst_n, data_in, output logic data_out);
    logic toggle, sync1, sync2;
    always_ff @(posedge clk_fast or negedge rst_n) if (!rst_n) toggle <= 0; else if (data_in) toggle <= !toggle;
    always_ff @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin sync1 <= 0; sync2 <= 0; data_out <= 0; end
        else begin sync1 <= toggle; sync2 <= sync1; data_out <= sync1 ^ sync2; end
    end
endmodule

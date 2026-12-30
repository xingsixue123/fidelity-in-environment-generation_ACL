module RefModule(input clk, rst_n, output logic data);
    logic [5:0] pattern;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin pattern <= 6'b001011; data <= 0; end
        else begin pattern <= {pattern[4:0],pattern[5]}; data <= pattern[5]; end
    end
endmodule

module RefModule (
    input  wire clk_fast,
    input  wire clk_slow,
    input  wire rst_n,
    input  wire data_in,
    output reg  data_out
);
    // fast domain: toggle a flag on every clk_fast edge where data_in is high
    reg flag;
    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)
            flag <= 1'b0;
        else if (data_in)
            flag <= ~flag;
    end

    // slow domain: two synchronizer stages, then a pulse from their XOR
    reg sync1, sync2;
    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            sync1    <= 1'b0;
            sync2    <= 1'b0;
            data_out <= 1'b0;
        end else begin
            sync1    <= flag;
            sync2    <= sync1;
            // high from the 2nd slow edge after the fast edge until the 3rd
            data_out <= sync1 ^ sync2;
        end
    end
endmodule

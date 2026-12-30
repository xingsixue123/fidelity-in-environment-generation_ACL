`default_nettype wire

module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    reg [5:0] r;   // rotates left (MSB first); data is its registered MSB

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            r    <= 6'b001011;
            data <= 1'b0;
        end else begin
            r    <= {r[4:0], r[5]};
            data <= r[5];
        end
    end
endmodule

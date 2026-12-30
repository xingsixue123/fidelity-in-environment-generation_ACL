module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    // 6-bit register initialised to 001011 rotating left each clock; data is a
    // registered copy of bit 5 (one cycle behind the rotation).
    reg [5:0] r;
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

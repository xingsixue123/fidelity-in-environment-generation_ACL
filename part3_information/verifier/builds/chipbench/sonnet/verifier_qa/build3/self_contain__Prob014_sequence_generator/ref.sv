module RefModule (
    input  clk,
    input  rst_n,
    output reg data
);
    // 6-bit register initialised to 001011 that rotates left by one each clock; data is a registered copy of bit 5
    // (so data lags the rotation by one clock). Async active-low reset: data = 0 and the sequence restarts.
    reg [5:0] seq;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            seq  <= 6'b001011;
            data <= 1'b0;
        end else begin
            seq  <= {seq[4:0], seq[5]};
            data <= seq[5];
        end
    end
endmodule

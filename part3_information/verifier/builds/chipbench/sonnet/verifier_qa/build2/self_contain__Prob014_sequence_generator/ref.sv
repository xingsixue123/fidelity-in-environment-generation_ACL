module RefModule (
    input  clk,
    input  rst_n,
    output reg data
);
    // 6-bit register initialised to 001011, rotating left each clock;
    // data is the registered copy of bit 5 (lags the rotation by one cycle).
    reg [5:0] sr;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr   <= 6'b001011;
            data <= 1'b0;
        end else begin
            sr   <= {sr[4:0], sr[5]};
            data <= sr[5];
        end
    end
endmodule

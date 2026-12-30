module RefModule (
    input  clk,
    input  rst_n,   // active low, asynchronous
    output reg data
);
    // data = registered copy of bit 5 of a 6-bit register initialised to 001011 that rotates left every clock
    reg [5:0] sr;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr   <= 6'b001011;
            data <= 1'b0;
        end else begin
            data <= sr[5];
            sr   <= {sr[4:0], sr[5]};
        end
    end
endmodule

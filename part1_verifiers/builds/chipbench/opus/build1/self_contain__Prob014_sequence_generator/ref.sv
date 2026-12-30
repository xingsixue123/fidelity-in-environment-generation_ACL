// Reference: 6-bit register initialised to 001011 rotating left each clock; data registered from
// its bit 5 (pre-edge). After reset: data = 0,0,1,0,1,1,0,0,1,... (one value per edge).
// Asynchronous active-low reset; data = 0 while rst_n is low.
module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    reg [5:0] sr;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr <= 6'b001011; data <= 1'b0;
        end else begin
            sr   <= {sr[4:0], sr[5]};
            data <= sr[5];
        end
    end
endmodule

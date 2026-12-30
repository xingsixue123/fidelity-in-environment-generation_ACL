// Reference: 6-bit register initialised to 001011 rotating left each clock; data is a registered
// copy of its bit 5 (0 during reset). Async active-low reset.
module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    reg [5:0] q;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) q <= 6'b001011;
        else        q <= {q[4:0], q[5]};
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) data <= 1'b0;
        else        data <= q[5];
    end
endmodule

// 6-bit register initialised to 001011 rotates left every clock; data is registered from bit 5
// (so it lags the rotation by one clock). rst_n: active-low asynchronous, data = 0 while low.
module RefModule (
    input  clk,
    input  rst_n,
    output reg data
);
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

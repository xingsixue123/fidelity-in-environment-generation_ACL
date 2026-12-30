`default_nettype wire
module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    reg [5:0] q;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            q    <= 6'b001011;
            data <= 1'b0;
        end else begin
            q    <= {q[4:0], q[5]};
            data <= q[5];
        end
    end
endmodule

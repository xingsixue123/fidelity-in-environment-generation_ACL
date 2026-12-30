// Reference: 6-bit register initialised to 001011 rotating left each clock;
// data is a registered copy of its bit 5. Async active-low reset (data = 0).
module RefModule (
    input      clk,
    input      rst_n,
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

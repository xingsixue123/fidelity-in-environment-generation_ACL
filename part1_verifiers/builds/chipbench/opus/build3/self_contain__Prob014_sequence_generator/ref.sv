// Reference model: 6-bit register initialised to 001011 rotating left each clock; data (registered)
// takes bit 5 of the register as of the previous edge. Output after reset: 0,0,1,0,1,1,0,0,1,...
// Async active-low reset (data = 0, sequence restarts).
module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    reg [5:0] seq;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            seq <= 6'b001011; data <= 1'b0;
        end else begin
            seq <= {seq[4:0], seq[5]};
            data <= seq[5];
        end
    end
endmodule

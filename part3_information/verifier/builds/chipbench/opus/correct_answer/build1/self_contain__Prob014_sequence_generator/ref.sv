`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 001011 sequence generator.  A 6-bit register initialised to 001011 rotates
// left each clock; data is a registered copy of its MSB (one clock behind).
// After reset release the edges produce 0,0,1,0,1,1,0,0,1,...  rst_n asynchronous, data=0.
module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    reg [5:0] rot;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rot <= 6'b001011; data <= 1'b0;
        end else begin
            rot  <= {rot[4:0], rot[5]};
            data <= rot[5];
        end
    end
endmodule

// Reference model: cyclic sequence generator 0,0,1,0,1,1 (001011), registered output.
// Asynchronous active-low reset: data = 0 and the sequence restarts while rst_n is low.
// After release, the k-th rising clock edge (k = 1,2,...) sets data to SEQ[(k-1) mod 6], SEQ = 0,0,1,0,1,1
// (equivalently: data <= bit 5 of a 6-bit register initialised to 001011 that rotates left every clock).
module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    reg [2:0] idx;   // index of the next sequence element to be emitted

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            idx  <= 3'd0;
            data <= 1'b0;
        end else begin
            case (idx)
                3'd0:    data <= 1'b0;
                3'd1:    data <= 1'b0;
                3'd2:    data <= 1'b1;
                3'd3:    data <= 1'b0;
                3'd4:    data <= 1'b1;
                default: data <= 1'b1;
            endcase
            idx <= (idx == 3'd5) ? 3'd0 : idx + 3'd1;
        end
    end
endmodule

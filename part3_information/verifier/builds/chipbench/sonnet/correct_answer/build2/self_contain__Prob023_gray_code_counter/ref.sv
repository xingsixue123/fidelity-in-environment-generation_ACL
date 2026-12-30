// Reference model: 4-bit Gray counter that advances every second clock.
// After reset (async, active low) the phase bit is 0: edge 1 only toggles the phase, edge 2 moves
// gray_out to 0001, edge 4 to 0011, ... i.e. gray_out = gray(floor(n/2) mod 16) after n edges.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg       phase;
    reg [3:0] bin;          // binary value corresponding to gray_out
    wire [3:0] bin_next = bin + 4'd1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase    <= 1'b0;
            bin      <= 4'd0;
            gray_out <= 4'd0;
        end else begin
            phase <= ~phase;
            if (phase) begin
                bin      <= bin_next;
                gray_out <= bin_next ^ (bin_next >> 1);
            end
        end
    end
endmodule

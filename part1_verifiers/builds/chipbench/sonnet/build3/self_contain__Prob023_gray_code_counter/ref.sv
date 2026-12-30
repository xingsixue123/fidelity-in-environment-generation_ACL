// Reference: 4-bit Gray code counter, steps once every two clocks.
// After reset release: edge 1 -> still 0000, edge 2 -> 0001, edge 3 -> 0001, edge 4 -> 0011, ...
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg phase;

    function [3:0] Ref_g2b(input [3:0] g);
        begin
            Ref_g2b[3] = g[3];
            Ref_g2b[2] = g[3] ^ g[2];
            Ref_g2b[1] = g[3] ^ g[2] ^ g[1];
            Ref_g2b[0] = g[3] ^ g[2] ^ g[1] ^ g[0];
        end
    endfunction

    function [3:0] Ref_b2g(input [3:0] b);
        Ref_b2g = b ^ (b >> 1);
    endfunction

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            gray_out <= 4'b0000;
            phase    <= 1'b0;
        end else begin
            phase <= ~phase;
            if (phase)
                gray_out <= Ref_b2g(Ref_g2b(gray_out) + 4'd1);
        end
    end
endmodule

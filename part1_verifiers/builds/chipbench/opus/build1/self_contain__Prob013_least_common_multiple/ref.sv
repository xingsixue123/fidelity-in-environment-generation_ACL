// Reference: GCD/LCM by repeated subtraction, one subtraction per clock.
//   edge sampling vld_in (idle): load a=A, b=B, prod=A*B
//   each following edge: a==b -> finish (registered vld_out=1, mcd_out=a, lcm_out=prod/a)
//                        a>b  -> a-=b ;  b>a -> b-=a
// vld_out is high for exactly the one cycle after the first cycle in which a==b.
// lcm_out/mcd_out are only specified while vld_out is 1 (X otherwise = not compared).
// A or B equal to 0 is outside the specification (never driven).
module RefModule #(parameter DATA_W = 8) (
    input                     clk,
    input                     rst_n,
    input      [DATA_W-1:0]   A,
    input      [DATA_W-1:0]   B,
    input                     vld_in,
    output     [DATA_W*2-1:0] lcm_out,
    output     [DATA_W-1:0]   mcd_out,
    output reg                vld_out
);
    localparam IDLE = 1'b0, CALC = 1'b1;
    reg                st;
    reg [DATA_W-1:0]   a, b;
    reg [DATA_W*2-1:0] prod, lcm_r;
    reg [DATA_W-1:0]   mcd_r;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= IDLE; a <= 0; b <= 0; prod <= 0; lcm_r <= 0; mcd_r <= 0; vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (st)
                IDLE: if (vld_in) begin a <= A; b <= B; prod <= A * B; st <= CALC; end
                CALC: if (a == b) begin
                          st <= IDLE; vld_out <= 1'b1; mcd_r <= a; lcm_r <= prod / a;
                      end else if (a > b) a <= a - b;
                      else b <= b - a;
            endcase
        end
    end
    assign lcm_out = vld_out ? lcm_r : {(DATA_W*2){1'bx}};
    assign mcd_out = vld_out ? mcd_r : {DATA_W{1'bx}};
endmodule

// Reference model of the iterative divider, written behaviourally (the quotient/remainder magnitudes are
// computed at once when the operation starts; the cycle behaviour is reproduced by an edge counter).
//   E0 = edge that samples start_i=1 while idle, E<k> = k-th edge after E0.
//   ready_o rises after E34 (E2 for a zero divisor); the sign correction uses the inputs present at E33.
module RefModule(
  input         clk,
  input         rst,
  input         signed_div_i,
  input  [31:0] opdata1_i,
  input  [31:0] opdata2_i,
  input         start_i,
  input         annul_i,
  output [63:0] result_o,
  output        ready_o
);
  localparam [1:0] S_IDLE = 2'd0, S_WORK = 2'd1, S_HOLD = 2'd2;

  reg [1:0]  st;
  reg [5:0]  age;        // index of the next edge (E<age>) while working
  reg        dz;         // divisor was zero when the operation started
  reg [31:0] qm, rm;     // magnitudes of quotient / remainder
  reg [63:0] held;       // final {remainder, quotient}

  wire        dividend_neg = signed_div_i & opdata1_i[31];
  wire        divisor_neg  = signed_div_i & opdata2_i[31];
  wire [31:0] a_abs = dividend_neg ? (32'd0 - opdata1_i) : opdata1_i;
  wire [31:0] b_abs = divisor_neg  ? (32'd0 - opdata2_i) : opdata2_i;
  wire        neg_q = signed_div_i & (opdata1_i[31] ^ opdata2_i[31]);
  wire        neg_r = signed_div_i & opdata1_i[31];
  wire        b_zero = (opdata2_i == 32'd0);

  assign ready_o  = (st == S_HOLD);
  assign result_o = ready_o ? held : 64'd0;

  always @(posedge clk) begin
    if (rst) begin
      st <= S_IDLE; age <= 6'd0; dz <= 1'b0; qm <= 32'd0; rm <= 32'd0; held <= 64'd0;
    end else begin
      case (st)
        S_IDLE: begin
          if (start_i) begin
            st  <= S_WORK;
            age <= 6'd1;
            dz  <= b_zero;
            qm  <= b_zero ? 32'd0 : (a_abs / b_abs);
            rm  <= b_zero ? 32'd0 : (a_abs % b_abs);
          end
        end
        S_WORK: begin
          if (annul_i) begin
            st <= S_IDLE;
          end else if (dz) begin
            if (age == 6'd2) begin
              held <= 64'd0;
              st   <= start_i ? S_HOLD : S_IDLE;
            end
            age <= age + 6'd1;
          end else begin
            if (age == 6'd33)
              held <= { neg_r ? (32'd0 - rm) : rm, neg_q ? (32'd0 - qm) : qm };
            if (age == 6'd34)
              st <= start_i ? S_HOLD : S_IDLE;
            age <= age + 6'd1;
          end
        end
        S_HOLD: begin
          if (!start_i) st <= S_IDLE;
        end
        default: st <= S_IDLE;
      endcase
    end
  end
endmodule
